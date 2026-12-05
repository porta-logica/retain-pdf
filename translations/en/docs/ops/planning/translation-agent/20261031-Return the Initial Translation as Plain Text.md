> English translation of [docs/ops/planning/translation-agent/20261031-初译交回纯文本.md](../../../../../../docs/ops/planning/translation-agent/20261031-初译交回纯文本.md). The Chinese original is authoritative.

# Initial Translation Submitted as Plain Text

2026-10-31. Following this, [the formula evaluation will no longer provide right or wrong answers](20261031-Formulas%20Are%20No%20Longer%20Judged%20Right%20or%20Wrong.md).

## User Feedback

"My idea is whether we can prevent the large language model from outputting JSON." The core reason for writing formulas as plain text is that JSON requires double escaping of backslashes.

## Investigation

I checked the 259 responses and 660 translated sentences from the shared cache for this paper task (`translation-agent-14`, which uses the JSON tool).  I found no instances of escaping errors. There were no control characters (`\t`, `\f`, `\b` which can be misinterpreted as tab characters), and no instances where backslashes in formulas were lost, leaving only `\` or `frac`.
Based on the ratio of requests received by the model, 200 out of 237 formulas (84%) were preserved verbatim in the first pass.  The errors were concentrated in 7 sections of page 4 and 20 errors on page 12.
(Previously, a version reported that "the most common error was missing backslashes in superscript references," but that was a misinterpretation: superscript references like `$ ^{17} $` were converted to footnote markers `{{fn:17}}` before being sent to the model.  The apparent errors only became apparent when comparing the rendered output to the original text.)

## Experimentation

I ran the same request (the original request from the first pass for each page of this task, 16 pages) three times, using the Haiku 5.5 model and three different submission methods: JSON tool (forced tool use, no thinking), plain text (default thinking), and plain text (thinking disabled).

| Submission Method | Formulas Preserved | `$` Missing | Rewritten | Missing Sections | Output Tokens (including thinking) |
|---|---|---|---|---|---|
| A: JSON Tool (forced, no thinking) | 441/488 (90.4%) | 37 | 10 | 2 | 64,000 (0) |
| B: Plain Text, Default Thinking | 474/488 (97.1%) | 10 | 4 | 0 | 178,000 (115,000) |
| C: Plain Text, Thinking Disabled | 421/478 (88.1%) | 33 | 24 | 5 | 62,000 (0) |

- In 3 sections on page 9, 8 formulas were "lost": The OCR misidentified the unit Å as `$ \hat{A} $` or wrote it as `$ \AA $`, and the model wrote it as "Å", which is correct.  Excluding these, method A had approximately 21 errors, method B had approximately 2, and method C had approximately 17.
- "Rewritten" refers to cases where the formula remained a formula but the notation was changed (e.g., `\mathrm{max}` → `\max`, `\mathrm{ran}` → `\text{ran}`), which look essentially the same.
- Conclusion: Simply switching from JSON to plain text (C) did not improve the results. The improvement came from enabling thinking (B). When forced to use the tool, the model did not engage in reasoning, which explains why the "JSON is the cause" statement was only partially correct. It wasn't the escaping itself, but the forced tool usage that disabled thinking.  Therefore, the preferred method is B: plain text submission with thinking enabled. The cost is approximately 2.8 times more output tokens (Haiku 5.5 costs $0.05 per million tokens, so a few extra cents for the entire paper), and slightly slower processing per page.

## Reference to Standard Translation Workflow (User: "Can you refer to our standard translation workflow?")

The standard workflow (using `direct_typst` by default) processes one section at a time: The original text is enclosed between `[BEGIN ORIGINAL TEXT]` and `[END ORIGINAL TEXT]`, and is submitted as plain text (with backslashes as-is).  The answer should only contain the translated text. The formula rules are defined in `prompts/translation_direct_typst_guidance.txt`:  LaTeX commands use a single backslash, are not converted to Unicode or similar commands, mathematical symbols and variables use `$` for superscripts and subscripts, there are no exposed LaTeX fragments, and only obvious OCR errors are corrected.  The formulas are not compared to the original text on a per-character basis, but only the presence/absence of `$` is checked. If a pair of `$` is missing, the formula is reprocessed to fix the syntax (using `translation_typst_repair.txt`).

I adopted the formula rules:  The prompt's 3rd rule was modified to follow the standard workflow (why use `$`, single backslash, no Unicode conversion, not written as plain text, only minimal corrections, no exposed LaTeX), and the 4th rule, "preserve variable names as-is," was changed to "preserve variable names in code" (to avoid misinterpretation as allowing the writing of variables as plain text).  I ran the plain text method twice again on the same 16 pages:

- Using the "one-to-one character matching" metric, the accuracy dropped to 87.7%, but many of the "errors" were actually necessary corrections: The OCR incorrectly rendered two consecutive subscripts as `\mathbf{F}_1_*` and corrected it to `\mathbf{F}_1^*` (which caused rendering errors on page 4), the unit `$ \mathring{A} $` was written as the word "Å", `$9.5$` was written as 9.5, and one formula was split into two. This "one-to-one character matching" metric is too strict.
- Using a more relevant metric—the presence of exposed mathematical notation (e.g., `n_L^max`, `δF_D`):

| Submission Method | Exposed Math in 32 Responses | Exposed Greek Letters and Math Symbols |
|---|---|---|
| A: JSON Tool (current method) | 18 instances, 3 sections (all from one of the runs on page 12) | 17 |
| C: Plain Text, Thinking Disabled | 6 instances, 2 sections | — |
| B: Plain Text, Default Thinking | 0 | 0 |
| B + Standard Workflow Formula Rules | 0 | 0 |

I adopted the last method: consistent with the standard workflow rules, and it also conveniently fixes OCR errors in the formulas. The request is changed to plain text, and if `$` is not paired, the formula is only repaired and not re-translated. These two changes will be implemented later.

## Changes to be Made

- The initial translation, re-translation, and editing process (`TranslationAgent._body`, which currently uses the tool) will no longer use the tool. The answer will be plain text, with each section marked with `@@ SECTION NUMBER` on the first line, followed by the translated text.
- Optional sections: `@@ TERMINOLOGY` (original text | translation | section number [| keep]), `@@ EXCEPTIONS` (section number | original word | translation | reason), and `@@ NOTES`. The format will be specified at the end of the system prompt, with placeholder text in angle brackets to prevent the model from copying the example terminology.
- `parse_answer`: Lines before the first `@@` and lines within ``` blocks should be ignored. Trailing `@@` on a heading line should be recognized. If a section is submitted twice, it is marked as a duplicate. If the answer is truncated by `max_tokens`, the last section is considered missing (leading to a re-translation). If a page contains no `@@` at all, it is considered not submitted. `format_answer` is the inverse function and is used for testing and with the test/mock models.
- The prompt will explicitly state: The request is in JSON format, and a single backslash in the original text is represented as two backslashes in the request. The program will handle cases where two consecutive backslashes are present in a formula but were not present in the original text, and combine them into one. (`restore_formulas`)
- The strict tool will still be used for proofreading and editing: The submitted content will primarily be tables of terms and issue lists, which are structured data and contain few formulas.
- The request itself will remain in JSON format (changing it to plain text would require too many changes to the testing and interface). We'll evaluate this based on the results of the experimental run.
- The `PROMPT_VERSION` will be increased to `translation-agent-15`. This will invalidate the old cache, requiring a full paid run for the entire document.

## To Do

- The depth of reasoning (`output_config.effort`, default is medium) has not been adjusted.
- Proofreading and editing still use the strict tool and no thinking. Whether to change this will be decided after evaluating the results of this version in a real-world scenario.
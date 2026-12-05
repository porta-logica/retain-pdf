> English translation of [docs/ops/planning/translation-agent/20261120-角色之间的信息传递第一批.md](../../../../../../docs/ops/planning/translation-agent/20261120-角色之间的信息传递第一批.md). The Chinese original is authoritative.

# Information Transfer Between Agents (First Batch)

2026-11-20

## Issue

The user reported issues with the prompts and the collaboration and information transfer between multiple agents. They provided the task `20261120000035-8c802a` (《The Interloper》, 209 pages, Haiku, translated in sections, re-using the previous complete reading) and requested a review of the logs and request cache. The review involved checking 25 sections, 30 section translations, 25 proofreading tasks, and 3 "fallback" checks (verifying each page). The identified issues will be addressed in three batches; this batch focuses on correcting only errors in information transmission caused by the program.

## Issues Identified (for this batch)

| Issue | Evidence |
|---|---|
| Incorrect book title | All agents received the title "Introduction": The title was taken from the first header block in the OCR output, which was the first chapter heading on the cover page. |
| Proofreaders forced to submit tasks | The request forced the use of `submit_review`. Out of 70 review tasks, 50 were edited with no changes to the original translation, with reasons such as "placeholder, no modification needed" or "translation is correct, this entry is not applicable." |
| Program overrides proofreader's rejections | In 16 accepted tasks, 5 had reasons such as "should be ignored" or "withdraw." The program made changes even when proofreaders indicated they shouldn't, including altering an index entry. |
| Fallback translators lack context | In 3 fallback requests, the context was empty (no terminology, names, or style). Translators had to insert entire sections (106 blocks) to translate 5 blocks, resulting in approximately 25,000 words per request. |

## Changes Implemented

- **Book Title:** The `agent_flow._document_title` function now prioritizes the book title from the original PDF metadata. It ignores invalid values (filenames, "Microsoft Word" prefixes, "untitled," purely numerical names) and falls back to the first header block from the OCR output. The `execution_runner` now passes the `source_pdf_path` to the agent engine. User-modified book titles during the translation phase are not yet accessible (not defined in the stage spec) but will be included in the spec in the future.
- **Proofreading:** The `must_fix` field is now a required field in the review task, placed after the `reason` and before the `fix` field (requiring a reason before determining whether to make a change). If `false`, the program will not make the change and will mark it as "withdrawn." The prompt now explicitly states that review tasks should only be created for sections that need to be changed, not for every block. Empty lists should be submitted for sections that are correct. Existing review tasks without a `must_fix` field will continue to be processed as before.
- **Fallback:** The `section.fallback_page` now only includes the problematic paragraph and the two paragraphs before and after it (for context). It also includes a context package with terminology, names, abbreviations, style, and previously translated sections.
- Versions: `translation-agent-20`, `agent-section-4`.

## Testing (Haiku, sections 42-69, re-using the previous complete reading)

- Book Title: The request now shows "The Interloper."
- Proofreading: When only the `must_fix` field was added, Haiku treated the proofreading task as a check for every block. This resulted in 40 tasks for three sections, almost all marked as "no errors" (which were then withdrawn, meaning no actual changes were made, but tokens were wasted). Adding the prompt "only create tasks for sections that need to be changed" reduced this to 9 tasks for the three sections, all of which were withdrawn by the proofreader.
- Potential for missed errors: To check if this change would lead to missed errors, three sections were reviewed with two versions of the prompt (one with the new instruction and one without). Each version was reviewed three times. The original prompt found 0, 0, and 1 errors. The new prompt found 0, 1, and 1 errors with 2, 1, and 0 errors respectively (two rounds of testing). Neither version resulted in missed errors.
- The sections were passed after being resubmitted only once, without triggering the fallback mechanism. The content of the fallback request is now fixed (only includes the two paragraphs before and after the problematic section, with terminology, names, and style).

## Next Steps

Haiku's proofreading often misses subtle errors in tone and nuance (e.g., suspected mistranslations, missing emphasis), catching only about one-third of them. The second batch of translators should report sections where they are "unsure." The proofreaders should focus on these sections and write back the terminology and names used in the corrections to the terminology table. Translators should provide a brief summary of each section when submitting their work to the next translator in the chain.
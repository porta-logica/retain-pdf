> English translation of [docs/ops/planning/ai-data-access/20261125-改译文按旧译文比对.md](../../../../../../docs/ops/planning/ai-data-access/20261125-改译文按旧译文比对.md). The Chinese original is authoritative.

# Comparing the Revised Translation with the Old Translation (Step 3, Part 1)

> Date: 2026-11-25
> Branch: `feat/revision-expected-text`
> Reason: [How does the AI obtain the book data?](20261124-How%20AI%20Accesses%20Book%20Data.md) Step 3: Add `PATCH` with `expected_translated_text`. The server compares the old translation.
> Remove the competition window between the agent's "read-then-write" process. User started working on this on 2026-11-25.

## Why not use the existing `expected_generation`?

The agent reads the Markdown files from the book folder. These files only contain anchors (block number, source task, page number) and no generation checkpoints. `expected_generation` represents the entire translated document as a single value.
If any other block is modified, the write-back process for this block will fail.  Instead, we should compare based on the content of each block, rejecting changes only when that specific block has been modified.

## Implementation

- Add an optional `expected_translated_text` field to the request body (with a maximum limit of 20000 characters, the same as `translated_text`).  Rust will pass this only to the write-back process of the translation package.
- The comparison is performed within the translation package (`workflow/revision.py`), while holding the checkpoint lock, after reading the current page, and before validating the new translation (`_check_expected_text`).
- Both the comparison and the write-back processes use the same lock, eliminating any window for contention.
- During the comparison, all whitespace is removed. The book folder export collapses multi-line text into a single line (`one_line`), and leading/trailing whitespace is ignored. Adding or removing a single space in Chinese is treated as the same sentence, which does not affect the determination of "whether it has been modified."
- Both the stored form (`protected_translated_text`, with placeholders if in placeholder mode) and the display form (`translated_text`) are considered.  The calling party should also replace any placeholders in the `_protected_form` before comparison.
- If there is a mismatch: return a 409 `TRANSLATION_REVISION_CONFLICT` error, with `reason = text_mismatch`. The `details.current_translated_text` field should contain the current display form, which the agent can then reread and modify. Nothing else is written.
- If this field is not provided, the behavior remains unchanged.  The frontend editor does not require this field (users are modifying it directly and do not need it).

## Changes Made

- Translation package `revision.py` (added `RevisionRequest.expected_translated_text` and `_check_expected_text`), pipeline entry point `entrypoints/revise_translation_item.py` reads it from standard input. Rust `ReviseTranslationItemRequest` added the field and includes `current_translated_text` in case of conflict.
- Two copies of the contract `translation-revisions.v1`: Added the field to the request, added `text_mismatch` to the reason, added `current_translated_text` to the error details, and regenerated.
- Documentation `docs/api/08-调试诊断/02-translation-debug.md`.
- Tests: Unit tests for the translation package (ensuring that different whitespace still results in a match, rejecting changes and not writing if modified, no comparison if the field is not provided, command-line entry point), and an end-to-end test for the rust_api.

## Remaining Steps for Step 3

AI-specific keys (add to the interface registration table and the calling `agent`), `retainpdf mcp` (`revise_translation`, `view_page`).
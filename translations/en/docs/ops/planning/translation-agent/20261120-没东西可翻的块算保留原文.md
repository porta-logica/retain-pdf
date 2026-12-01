> English translation of [docs/ops/planning/translation-agent/20261120-没东西可翻的块算保留原文.md](../../../../../../docs/ops/planning/translation-agent/20261120-没东西可翻的块算保留原文.md). The Chinese original is authoritative.

# Blocks with Nothing to Translate: Keep the Original Text

2026-11-20, branch `fix/nothing-to-translate`. User feedback (from the frontend): Blocks with nothing to translate should not be considered "not translated."

## Background

The current version of "The Interloper" (task 20261119033954-b3f920) has 12 blocks with `final_status=failed`.  11 of these blocks contain only citations in the footnotes (e.g., "35. Brown-Saracino 2014, 43.", "9. Abend 2014; Khurana 2007; Schleef 2005."), while only 1 block truly has no translatable content in the main text.
The citations are sent to the model, and the original text is returned for comparison to detect missed translations. After several attempts, these blocks ended up in the "dead letter" queue. The "pending" items on the page footer and the "not translated" status in the book details both show `final_status=failed` for these 11 items, leading to them being flagged as issues.

## Solution

- Rule Change: The core `checks.nothing_to_translate(original_text)` function should now consider blocks with Chinese original text as "not applicable."
  - `skip_citation_only`:  This flag should only apply to blocks containing citations (author, year, page number, or Ibid.). It should handle cases with one author, two authors (A and B), three or more authors (A, B, and C), or "et al."  Previously, citations with three or more authors were incorrectly flagged as needing translation (e.g., "31. Petriglieri, Ashford, and Wrzesniewski 2019."). The check rule version has been updated to `translation-agent-checks-10`.
  - `skip_no_prose`: This flag should apply when, after removing formulas, inline code, superscripts, reference numbers, and URLs, a block contains no English words (capitalized or lowercase, and at least three letters long).  This includes blocks containing only numbers, symbols, URLs, code, or entire formulas.
- Future Implementation: Before sending a block to the translation engine, the system will now mark it as "keep original text" (`agent_flow.skip_nothing_to_translate`), similar to how headers, post-index entries, and other non-translatable elements are handled. The reason for this decision will be documented, and members of the follow-up team will be notified.
  These blocks will no longer trigger translation requests.
- For Books Already Translated: Use the command `python -m retainpdf_translation_agent_engine.reclassify <task_directory>` with the `--apply` flag to update the translation records for blocks that are currently marked as `final_status=failed`. This will avoid the need to re-translate these blocks. The system does not currently calculate these "keep original" blocks in the reading interface. The general data retrieval API (`/data/translation_items`) and the quality report both directly read the page records.  Duplicating this logic in Rust would create inconsistencies. The completion summary for a task (e.g., "N content blocks were kept as original text and not translated") is written at the end of the task and will not be changed retroactively.
- Quality Assurance: The quality assurance process currently only checks blocks with `final_status=translated` (`services/quality/qa/units.py`). Blocks with `final_status=failed` or marked as "keep original" will not be included in the `qa_violations` report, so no changes are needed there.

## Not Implemented

- The legacy translation engine does not include this step. Its citations are either translated by the model or marked as "keep original" by the model (`skip_model_keep_origin`), so they rarely end up in the "failed" status.
- An entire bibliographic entry (e.g., "Keenan, Marie. 2013. Child Sexual Abuse and the Catholic Church.") containing a book title is not considered "nothing to translate."  Bibliographic entries are already marked as "do not translate" during the OCR normalization process.
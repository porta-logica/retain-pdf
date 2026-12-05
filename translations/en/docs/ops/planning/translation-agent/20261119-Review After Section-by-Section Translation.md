> English translation of [docs/ops/planning/translation-agent/20261119-按节翻译后的审校.md](../../../../../../docs/ops/planning/translation-agent/20261119-按节翻译后的审校.md). The Chinese original is authoritative.

# Post-translation Review: Review each section for meaning, without reading the entire Chinese text.

2026-11-19. Following up on [Section-by-section translation](20261119-Translate%20by%20Section.md) (the second version will not be reviewed).

## Experiment

Using the same 6 pages from "Ethnographic Introduction" (15 paragraphs, the title is already translated), compare three post-processing methods on the Haiku section-by-section translation: blind review, and a translation from a translation agency (used as a reference).

| | Method | Request | Result |
|---|---|---|---|
| A | No review | 0 |  |
| B | Review for meaning only ( `review_page(accuracy_only=True)`, once per section) | 1 | 1 out of 2 submitted lists had 1 error. |
| C | B + No reading of the Chinese text (the editor only uses the Chinese text and only modifies parts that don't sound like Chinese) | 2 | Modified 10 paragraphs; upon comparison with the original text, 2 paragraphs had the meaning altered (deleted "a sense of relief" which contradicted the previous "clumsily caught," deleted "unsurprisingly" which changed the tone). |

User: "I don't think there's much difference between these translations," and also said that some paragraphs in the section-by-section translation are "better than the translation agency's."

## Decisions

- The main improvement comes from the section-by-section translation itself. Requesting a second read-through of the Chinese text does not show any benefit and may subtly distort the meaning, so **we will not do this**.
- We will keep the review for meaning, but perform it **once per section** (the first version was once per page): This increases the request count, but Haiku costs less than 1 US cent, and this time we caught a real mistranslation, with minimal changes to the writing.
  `translate_section(review=True)`: This is enabled when `review` is set to true (the official process already passes `review=True`); only submit lists related to meaning (mistranslations, omissions, additions, tone, terminology). Terminology entries that have been finalized and locked are passed to the reviewers. The editorial team will add a `review_started` / `review_done` event. The page number will be recorded as the first page of the section.

## Evaluation Samples (to be created)

To avoid drawing conclusions based only on 6 pages from one book, we are adding two more samples (books that have already been translated, but will not be added to the repository):

| Sample | Paragraph | Original official translation | Second version (Haiku section-by-section translation + meaning review) |
|---|---|---|---|
| 1 | "The Interloper," pages 12-17 (Introduction) | First version, qwen3.8-flash | See above; also includes a translation from a translation agency for reference. |
| 2 | "The Interloper," pages 46-51 (Beginning of the chapter on airport security, field narrative) | First version, qwen3.8-flash | 1 section, translated 1 time + reviewed 1 time, 28 segments translated. |
| 3 | "Handbook of the Clinical Treatment of Infidelity," pages 70-75 (Clinical explanations with case examples) | Legacy process, Qwen3.8-27B | Determined to be a popular reading through a full read-through; page 73 has a heading divided into 2 sections, one section was missed and resubmitted; 43 segments translated. |

The blind review results for samples 2 and 3 will be added to the next record after the users have reviewed them.
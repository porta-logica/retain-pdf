> English translation of [docs/ops/planning/translation-agent/20261120-通读样张.md](../../../../../../docs/ops/planning/translation-agent/20261120-通读样张.md). The Chinese original is authoritative.

# Reviewing Sample Chapters

2026-11-20. Phase 3, Step 2 (3b).

## Background

Sonnet reviewed rule #6: The reviewer determines the genre and writing style based on a sample of the entire book, typically the first 6000 words. Publishers often include copyright pages, tables of contents, acknowledgments, etc. The genre is assessed only once, and if categorized as "other" or "textbook" for humanities texts, the review follows the standard page-by-page process.

## Changes Made

- `reader.body_paragraphs`: This section now skips over sections such as the table of contents, acknowledgments, copyright information, dedications, author introductions, and figure/table lists (until the next heading). It also skips over footnotes, bibliographies, indexes, glossaries, and appendices (although footnotes are still divided into chapters and subheadings, so the skipping stops at the end of the chapter). Sections containing copyright symbols (©), the word "copyright," ISBN numbers, "All rights reserved," and "cataloging in publication" data are also skipped.
- `reader.sample_text`: The sample text now begins with the first paragraph that is 60 words or longer. For longer books, 2000 words are extracted from the main text at 8%, 40%, and 70%, separated by "..." ellipses. For shorter works (e.g., dissertations), the sample is still taken from the beginning. The first sample does not start at word 0 because the back cover endorsements, author introductions, and publisher's notes often lack consistent headings, making it difficult to extract cleanly based on headings.

## What Was Reviewed

Sample chapters from 7 books were reviewed. Previously, the samples were taken from the title page and copyright statement. Now, the samples are taken from the introduction, a chapter about Disney, and a chapter about SNECMA. For "Electricity and Magnetism," the previous samples were from the back cover introduction and author biography; the new samples are from the main text and example problems. For "Infidelity," the first sample previously included a line of cataloging information; the new samples are from the main text.

Reviewers (Haiku) were asked about the new and old samples for each of the 7 books. The genre classifications remained the same (2 humanities & social sciences, 2 textbooks, 1 technical manual, 2 dissertations), and there were no instances of misclassification in the library. The main benefit of this step is in the writing style assessment: reviewers are now evaluating the main text, rather than the copyright page or endorsements.
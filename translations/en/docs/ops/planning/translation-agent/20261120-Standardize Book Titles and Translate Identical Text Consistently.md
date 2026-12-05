> English translation of [docs/ops/planning/translation-agent/20261120-书名统一和同文同译.md](../../../../../../docs/ops/planning/translation-agent/20261120-书名统一和同文同译.md). The Chinese original is authoritative.

# Standardized Book Titles and Consistent Translations

2026-11-20, branch `fix/agent-book-title`. The frontend displays the book title on the reading page, and users ask the backend how to handle it.

## Background

In the book "The Interloper" (task 20261119033954-b3f920), the title on the cover and in the table of contents is "闯入者" (Chuànrùzhě), while the title on the title page is "THE INTERLOPER".
The proofreader assigns a translation for each title based on the block number. Capitalized titles on the title page are recognized as body text by OCR and are not included in the title list, allowing the translator to freely interpret them.
The same title and subtitle should have the same translation throughout the entire book.

## Implementation

- **Proofreaders submit book title translations:** The `submit_reading` function now has a required field `book_title` (the Chinese translation of the book title, without quotation marks).
  This field was previously optional, but proofreaders often did not provide it, so it is now required. The prompt version has been updated to `translation-agent-23`.
- **Only ask about identical titles once:** The `read_document` function now merges titles based on "identical text" (case-insensitive, punctuation and whitespace ignored, using `same_text_key`).
  If a group of titles includes a body text title, the body text title is used for the translation, and the translated text is applied to all blocks in the group. Previously, identical titles on the cover, title page, and table of contents might have ended up in different batches.
- **Consistent translation:** (`apply_reading`) When a book title is used as a title, the book title translation is used. If a block of text is identical to an existing title or to the main title (including the text before the colon), the same translation is used without prompting the translator. This applies to short blocks (16 words or less), such as capitalized titles on the title page (which are recognized as body text), subtitles, and chapter names in the header.
- **Book titles are not included in the glossary:** The glossary matching is case-insensitive. When a book title is a common phrase (e.g., "The Gift"), it can lock the translation for the phrase "the gift" in the body text as well.

## Two related issues fixed (identified during the same testing)

- **All-uppercase text is treated as untranslatable:** The logic "blocks with no translatable content retain the original text" (merged on the same day) only recognizes lowercase letters when determining "whether there is English text to translate."
  Therefore, "THE INTERLOPER," "CONTENTS," and all-uppercase subtitles were skipped. Now, all-uppercase words with four or more letters are also considered (three-letter abbreviations like "DNA" and "USA" are still considered abbreviations).
- **Blocks marked as "retain original text" before being sent to the agent are not saved:** Only the pages with the agent's results are saved. Pages that are entirely in the original text (e.g., index, notes, title page) are saved with a status of "to be translated, no status" (the "retain original text for the index" feature, merged on the same day, also had this issue. In testing, 95 out of 100 index entries in one book were in a blank state). Now, the changes are saved immediately after being marked.

## Testing

The code in the branch was run on the first 20 pages of "The Interloper" (agent + haiku). The proofreader submitted the book title "闯入者" (Chuànrùzhě). The title on the cover, title page (capitalized titles on pages 2 and 10), and in the table of contents was translated as "闯入者" (Chuànrùzhě). The capitalized subtitles and subtitles below the titles were translated as "田野中抵制的启示" (Tiányě zhōng dǐzhì de qǐshì). "CONTENTS" was translated as "目录" (Mùlù). Only URLs and a string of numbers remained as untranslatable.

## Books that have already been translated

No automatic changes are made. To standardize book titles, those specific sections need to be re-translated (re-translation uses the same proofreading, caching, and prompts, so the effort is minimal).
> English translation of [docs/ops/planning/reader-ask/20261130-回答精确到句的出处.md](../../../../../../docs/ops/planning/reader-ask/20261130-回答精确到句的出处.md). The Chinese original is authoritative.

# Accurately Attributing Sentences in AI Responses (Proposal)

> Date: 2026-11-30
> Reason: User: "For the AI question answering section, it would be best if we could add a tool that allows the AI to provide answers with precision down to each page, specifying the number of paragraphs and the specific sentences within them...
> Our AI answers could then be hovered over to directly view the source."
> User Suggestion: The source should be written as "**Paragraph Number + Sentence Number**" (e.g., `[[p012-b0003#2]]`). The reading tool should break down each paragraph into sentences, mark them with periods, and provide this information to the AI.

## Current Situation

- **Paragraph Number:** The `read_pages` and `search_book` functions (in `retainpdf-library/src/ai_control/book.rs`) include the paragraph number `[p012-b0003]` in the text provided to the AI.
However, there is no convention for how the AI should write the source in its responses, so it typically writes "Page 12."
- **Location:** In the OCR normalized document (`ocr/normalized/document.v1.json`), each paragraph has a `bbox`, and each line in `lines[]` has its own `bbox` and text.
The accuracy of the location depends on the provider (`bbox_precision`).

## Desired Outcome

1. **The AI reads the original text and marks it with sentence numbers:**
- In the `read_pages` function, each original text paragraph should be formatted as: `[p012-b0003] Original Text ⁽¹⁾The first sentence. ⁽²⁾The second sentence.`
- Paragraphs matched by `search_book` should also have sentence numbers.
- The translation should not be marked (because the sentences in the translation may not align with the sentences in the original text, see below).
2. **The AI should include the source in its responses, and be instructed to do so in the prompt:**
- For a single sentence: `[[p012-b0003#2]]`
- For several consecutive sentences: `[[p012-b0003#2-4]]`
- For an entire paragraph: `[[p012-b0003]]`
- If there are multiple sources for a statement, they should be listed side by side.
- Only paragraphs that have been read should have paragraph numbers.
3. **The front-end should display small indicators:**
- When the mouse is hovered over, a tooltip should appear: the original text sentences should be highlighted within the paragraph, along with the translation for that paragraph, the page number, and a thumbnail of the page, highlighting the location.
- Clicking on the indicator should jump to that location on the page and highlight it.
- If the source does not match (paragraph number does not exist, or sentence number is out of range), it should be displayed as normal text, without an error message.
4. **The back-end should provide an endpoint for looking up sources, which the front-end tooltip can use:**

```http
GET /api/v1/jobs/:job_id/reader/citations?ref=p012-b0003%232&ref=p013-b0001
```

```json
{
"citations": [{
"ref": "p012-b0003#2",
"found": true,
"item_id": "p012-b0003",
"sentences": [2, 2],
"page": 12,
"page_index": 11,
"block_bbox": [72.0, 140.2, 540.1, 260.8],
"sentence_boxes": [[72.0, 180.1, 540.1, 192.4], [72.0, 194.0, 310.6, 206.3]],
"box_precision": "line",
"source_text": "整段 original text",
"source_range": [58, 131],
"sentence_text": "第 句 original text",
"translated_text": "整段 translation text",
"translated_range": null
}]
}
```

- **`sentence_boxes`**: These are the bounding boxes of the lines containing the sentences. If a line contains only a portion of a sentence, it is截 (truncated) based on the number of characters, and `box_precision` is set to `line_estimate`.
If the frontend has a PDF text layer, you can use `sentence_text` to find the corresponding text within the layer, which can improve the accuracy of the bounding boxes.
- **`translated_range`**: The `translation text` is segmented into sentences using the same rules as the original text. If the number of sentences is the same, the corresponding range is assigned to each sentence. If the number of sentences is different, the value is `null`, and the entire translated segment is displayed in the frontend.
- If a paragraph number does not exist, `found: false`. A maximum of 50 `ref` values are allowed per request.
- The contract is `reader-citations.v1` (with `client_name: getCitations`), and the endpoint is accessed via `by(web)`.
- **Retrieval based on task**: The question and answer records are already associated with a `job_id`.

## Sentence Segmentation

- **Where to segment**: Sentence segmentation is performed in a single location. The Rust code is located next to `book.rs` (in `sentences.rs`), and it is shared by `read_pages` and the endpoint for finding citations.
Therefore, the punctuation marks seen by the AI and the punctuation marks identified by the floating card parsing will always match, preventing the model from simply copying characters.
- **Rules**:
- For English, sentences are split based on `. ? !` followed by a space or a capital letter or a quotation mark. Common abbreviations (e.g., i.e., Fig., Eq., et al., Dr., No., single letters with periods) and decimal numbers are excluded from the splitting.
- For Chinese and Japanese, sentences are split based on `。！？；`.
- Sentences are not split within formulas (`$…$`), quotation marks, or parentheses.
- Sentences that are too short (less than 4 characters) are merged with the preceding sentence.
- **The rules have a version number (`sentences.v1`):**
- Changes to the rules result in a new version.
- The version used when creating the answer is stored in the question and answer records (in the metadata of `ask_messages`, which is only appended).
- The citation endpoint includes a `?v=` parameter to specify which version of the rules to use. This ensures that the citations for older answers do not become incorrect due to changes in the rules.
- **Sample testing**: Approximately 200 segments are selected from sample books to create test cases and verify the accuracy of the sentence segmentation results.

## Areas for Modification

- `retainpdf-library`:
- `ai_control/sentences.rs` (new);
- `read_pages` and `search_book` in `book.rs` now include periods;
- Added view for citing sources.
- Reading text changes:
- `tests/fixtures/ai_control/book_cases.json` (the version generated by Python) needs to be re-recorded;
- The Python `tools.py` and pi `control.ts` files are just proxies and do not need to be modified;
- The old tool that is returned when no token is available does not include periods and does not provide instructions on how to cite sources.
- **Prompts:**
- Added "How to cite sources" to the three places where reading is discussed: the built-in agent's `ask_system.txt`, the `CONTROL_INSTRUCTIONS` for `retainpdf mcp`, and the copy of the pi extension;
- The tests for the system prompts' snapshots are also being re-recorded.
- **New endpoint**: Added source citation functionality to the routes in `backend/api`, placing it in the reader class for jobs (`/jobs/:job_id/reader/citations`). It follows the same 8-category structure as `/jobs` and is not placed at the top level.
- **Contract:** `reader-citations.v1` (two versions), parity, `npm run generate/build/test`; the client-side code generated by the frontend will be supplemented by the frontend team.
- **Documentation:** Added a section "Citations in the answer" to `docs/api/16-AI/01-Reading page questions.md`; added the source citation endpoint to `docs/api/12-Reading/`.
- **Handover (Frontend):**
- In the answers, `[[…]]` will be displayed as footnotes, pop-up cards, and highlighted links;
- When saving as notes, the source will be included.

## Important Considerations

- **Word Count:** The inclusion of periods increases the word count of the reading text by approximately 3%. The maximum word count for `read_pages` remains the same, and any excess will be truncated.
- **Model May Not Cite Sources or May Cite Incorrect Sources:**
- If the model cites an incorrect source, the pop-up card will display "Source not found" – do not treat this as a critical error;
- Whether to have the backend check the answers after generation and remove incorrect citations will be evaluated based on the frequency of errors.
- **Continued Paragraphs:** (A paragraph that spans multiple pages is split into two parts): Each part has its own paragraph number, and each part is separated into sentences. The citation refers to the specific part it applies to.
- **Translation Mismatch:** Only provide complete paragraph translations; do not attempt to force a one-to-one correspondence between sentences. In the future, if the agent translation engine remembers the sentence-by-sentence correspondence, it can be used.

## Two-Step Process

1. **Backend:** Sentence segmentation, add periods to reading tools, prompts, source citation endpoint, contract, and documentation. This will be done in one branch and one pull request.
2. **Frontend Integration:** Footnotes, pop-up cards, and link highlighting. The frontend team will handle this as a conversation, and the backend team will notify them once the changes are merged.

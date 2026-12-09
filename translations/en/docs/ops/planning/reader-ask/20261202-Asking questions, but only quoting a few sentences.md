> English translation of [docs/ops/planning/reader-ask/20261202-提问只带那几句.md](../../../../../../docs/ops/planning/reader-ask/20261202-提问只带那几句.md). The Chinese original is authoritative.

# Questioning: Only Including the Specified Sentences

2026-12-02, User: "I've noticed that when asking AI questions, the included text is always a whole paragraph, rather than a localized section within a bounding box."

## Previously

When right-clicking "Ask here", selecting text, and choosing "Ask about this section", the original text and translation are displayed as entire blocks (file: `packages/reader/src/ask/anchor.ts`).
If text is selected, it includes "selected text + entire original block + entire translation block". If no text is selected, it displays the entire block. Often, a block contains a large paragraph (summary, or a paragraph with thousands of characters).
Asking a question based on an entire paragraph can lead the AI to misinterpret the context, and the conversation can quickly become lengthy.

## Currently

Before opening the question window, the text is narrowed (file: `packages/reader/src/ask/anchor-sentences.ts`):

- **Sentence splitting is handled by the backend:** The `reader/citations` endpoint is called twice. First, the entire block (`p012-b0003`) is queried to get the number of sentences. Then, each sentence is queried individually (`p012-b0003#1…#n`) to retrieve the position of each sentence within the original text and translation, as well as the bounding box on the original text page. This uses the same sentence-splitting logic as in the AI's responses, and the frontend does not perform its own sentence splitting. This endpoint is already used by the frontend and does not require changes on the backend.
- **Selecting the relevant sentences:** If text is selected, the position of the selected text within the original text (or the translation if the original text is not found) is identified, and the corresponding sentences are included. If no text is selected, the system determines which sentence the mouse is pointing at (the original text section has bounding boxes for each sentence; the translation section does not have individual bounding boxes, so the sentence is estimated based on the proportion of translation characters). One sentence is included before and after the selected or hovered-over sentence.
- **What is included:** Both the original text and translation are replaced with the selected sentences. The citation includes the phrase "Sentences 3-5 of this section (total of 9 sentences, only these sentences are included)". The block number is formatted as `p012-b0003#3-5`, informing any connected reading tools agent that the entire block can be read using the block number. A label above the input box indicates "Sentences 3-5".
- **Still includes entire blocks in certain cases:** If the original text is less than 200 characters, if the number of sentences is too small (adding a sentence would create a whole block), if it's a formula, table, or diagram, if the citation port is unavailable, if the request fails, or if the backend original text is different from what is displayed here, the entire block is still included to avoid freezing the window (maximum wait time is 1.2 seconds).

## Testing

On a local machine with the `babeldoc-10p` ebook, page 1 has a summary (1479 characters, 8 sentences). Right-clicking at 60% of a paragraph includes sentences 4-6 (approximately 600 characters).
Selecting a portion of sentence 2 includes sentences 1-3, with the label "Page 1 · Introduction · Sentences 1-3 · Selected 123 characters".

## Not Implemented

- The citation saved in the conversation history (`selection.source_text`) includes the narrowed sentences. Since the contract does not have a sentence field, these sentences are still used when generating a new response.
- Selections that span multiple blocks only recognize the block containing the center point (same as before).
